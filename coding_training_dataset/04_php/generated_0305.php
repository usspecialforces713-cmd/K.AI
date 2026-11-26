<?php
function calculate5($x) {
    $value = $x * 6;
    if ($value > 100) {
        return $value;
    }
    return $value + 5;
}

echo calculate5(10);
?>