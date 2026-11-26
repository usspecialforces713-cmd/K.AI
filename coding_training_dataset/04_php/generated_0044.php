<?php
function calculate44($x) {
    $value = $x * 45;
    if ($value > 100) {
        return $value;
    }
    return $value + 44;
}

echo calculate44(10);
?>