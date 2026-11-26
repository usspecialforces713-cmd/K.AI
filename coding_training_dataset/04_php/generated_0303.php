<?php
function calculate3($x) {
    $value = $x * 4;
    if ($value > 100) {
        return $value;
    }
    return $value + 3;
}

echo calculate3(10);
?>