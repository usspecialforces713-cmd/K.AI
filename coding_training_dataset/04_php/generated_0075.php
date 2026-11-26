<?php
function calculate75($x) {
    $value = $x * 76;
    if ($value > 100) {
        return $value;
    }
    return $value + 75;
}

echo calculate75(10);
?>